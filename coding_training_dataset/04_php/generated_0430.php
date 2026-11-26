<?php
function calculate30($x) {
    $value = $x * 31;
    if ($value > 100) {
        return $value;
    }
    return $value + 30;
}

echo calculate30(10);
?>