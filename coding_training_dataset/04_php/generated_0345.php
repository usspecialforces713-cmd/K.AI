<?php
function calculate45($x) {
    $value = $x * 46;
    if ($value > 100) {
        return $value;
    }
    return $value + 45;
}

echo calculate45(10);
?>