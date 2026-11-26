<?php
function calculate70($x) {
    $value = $x * 71;
    if ($value > 100) {
        return $value;
    }
    return $value + 70;
}

echo calculate70(10);
?>