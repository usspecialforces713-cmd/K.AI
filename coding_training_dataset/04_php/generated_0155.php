<?php
function calculate55($x) {
    $value = $x * 56;
    if ($value > 100) {
        return $value;
    }
    return $value + 55;
}

echo calculate55(10);
?>